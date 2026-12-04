"""
Feature tests for CLICK-003: Structured Command Invocation Metadata.
Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
"""
from __future__ import annotations

from datetime import datetime
import os

import pytest

import click
from click.testing import CliRunner


def test_invocation_record_sources_cli_env_default(monkeypatch):
    from click.invocation import InvocationRecord

    monkeypatch.setenv("APP_HOST", "127.0.0.1")
    seen_record = {}

    @click.command()
    @click.option("--port", type=int, default=8000)
    @click.option("--host", envvar="APP_HOST", default="0.0.0.0")
    @click.option("--workers", type=int, default=4)
    @click.pass_context
    def serve(ctx, port, host, workers):
        seen_record["rec"] = ctx.invocation_record
        click.echo(f"{host}:{port}:{workers}")

    runner = CliRunner()
    result = runner.invoke(serve, ["--port", "9090"])
    assert result.exit_code == 0, result.output

    rec = seen_record["rec"]
    assert isinstance(rec, InvocationRecord)
    assert rec.command_name == "serve"
    assert rec.pid == os.getpid()
    assert isinstance(rec.invocation_time, datetime)
    assert len(rec.invocation_id) == 36
    assert rec.parent_invocation_id is None
    assert rec.invoked_params["port"] == "cli"
    assert rec.invoked_params["host"] == "env"
    assert rec.invoked_params["workers"] == "default"


def test_invocation_record_nested_group_lineage():
    from click.invocation import InvocationRecord

    records = {}

    @click.group()
    @click.pass_context
    def cli(ctx):
        records["parent"] = ctx.invocation_record

    @cli.command()
    @click.argument("target")
    @click.pass_context
    def deploy(ctx, target):
        records["child"] = ctx.invocation_record
        click.echo(target)

    runner = CliRunner()
    result = runner.invoke(cli, ["deploy", "prod"])
    assert result.exit_code == 0, result.output

    parent_rec = records["parent"]
    child_rec = records["child"]
    assert isinstance(parent_rec, InvocationRecord)
    assert child_rec.command_name == "deploy"
    assert child_rec.parent_invocation_id == parent_rec.invocation_id
    assert child_rec.invocation_id != parent_rec.invocation_id
    assert child_rec.invoked_params["target"] == "cli"


def test_invocation_record_serialization_and_validation():
    from click.invocation import InvocationRecord

    rec = InvocationRecord(command_name="build")
    rec.record_param("mode", "cli")
    payload = rec.to_dict()
    assert payload["command_name"] == "build"
    assert payload["invoked_params"] == {"mode": "cli"}
    assert isinstance(payload["invocation_time"], str)

    with pytest.raises(ValueError):
        rec.record_param("x", "invalid_source")
