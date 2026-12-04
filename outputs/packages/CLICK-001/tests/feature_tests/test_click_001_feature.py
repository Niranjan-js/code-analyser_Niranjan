"""
Feature tests for CLICK-001: Environment Variable Precedence Profiles.
Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
"""
from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


def test_precedence_profile_cli_override_and_ctx_meta(monkeypatch):
    from click.precedence import PrecedenceProfile

    monkeypatch.setenv("MYAPP_PROFILE", "production")
    monkeypatch.setenv("PRODUCTION_PORT", "9000")
    monkeypatch.setenv("PORT", "8000")

    captured = {}
    profile = PrecedenceProfile(profile_env_var="MYAPP_PROFILE")

    @click.command(context_settings={"precedence_profile": profile})
    @click.option("--port", envvar="PORT", type=int, default=3000)
    @click.pass_context
    def cli(ctx, port):
        captured["port"] = port
        captured["profile"] = ctx.meta.get("precedence_profile")
        click.echo(f"{port}:{captured['profile']}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0, result.output
    assert captured["port"] == 9000
    assert captured["profile"] == "PRODUCTION"
    assert result.output.strip() == "9000:PRODUCTION"


def test_precedence_profile_fallback_to_base_envvar(monkeypatch):
    from click.precedence import PrecedenceProfile

    monkeypatch.setenv("MYAPP_PROFILE", "staging")
    monkeypatch.delenv("STAGING_PORT", raising=False)
    monkeypatch.setenv("PORT", "7000")

    profile = PrecedenceProfile(profile_env_var="MYAPP_PROFILE")

    @click.command(context_settings={"precedence_profile": profile})
    @click.option("--port", envvar="PORT", type=int, default=3000)
    def cli(port):
        click.echo(str(port))

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "7000"


def test_precedence_profile_auto_envvar_and_multivalue_flag(monkeypatch):
    from click.precedence import PrecedenceProfile

    monkeypatch.setenv("MYAPP_PROFILE", "prod")
    monkeypatch.setenv("PROD_MYAPP_TAG", "alpha beta")
    monkeypatch.setenv("MYAPP_TAG", "fallback")
    monkeypatch.setenv("PROD_DEBUG", "true")
    monkeypatch.setenv("DEBUG", "false")

    profile = PrecedenceProfile(profile_env_var="MYAPP_PROFILE")

    @click.command(
        context_settings={
            "auto_envvar_prefix": "MYAPP",
            "precedence_profile": profile,
        }
    )
    @click.option("--tag", multiple=True)
    @click.option("--debug", is_flag=True, envvar="DEBUG")
    def cli(tag, debug):
        click.echo(f"{','.join(tag)}|{debug}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "alpha,beta|True"


def test_precedence_profile_inactive_and_singleton(monkeypatch):
    from click.precedence import PrecedenceProfile, get_active_profile, set_active_profile

    monkeypatch.delenv("MYAPP_PROFILE", raising=False)
    monkeypatch.setenv("PORT", "5000")

    profile = PrecedenceProfile(profile_env_var="MYAPP_PROFILE")
    assert profile.active_profile is None
    assert profile.resolve("PORT") == "5000"

    set_active_profile(profile)
    try:
        assert get_active_profile() is profile
    finally:
        set_active_profile(None)
    assert get_active_profile() is None
