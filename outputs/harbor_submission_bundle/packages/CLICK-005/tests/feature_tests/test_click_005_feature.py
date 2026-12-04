"""
Feature tests for CLICK-005: Command Execution Lifecycle Hooks.
Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
"""
from __future__ import annotations

import pytest

import click
from click.testing import CliRunner


def test_before_and_after_invoke_execution_order():
    log = []

    @click.command()
    @click.option("--who", default="world")
    def greet(who):
        log.append(f"cmd:{who}")
        click.echo(f"hi {who}")

    @greet.before_invoke
    def before_one(ctx):
        assert isinstance(ctx, click.Context)
        log.append(f"before1:{ctx.params['who']}")

    @greet.before_invoke
    def before_two(ctx):
        log.append("before2")

    @greet.after_invoke
    def after_one(ctx):
        log.append("after1")

    @greet.after_invoke
    def after_two(ctx):
        log.append("after2")

    runner = CliRunner()
    result = runner.invoke(greet, ["--who", "niran"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "hi niran"
    assert log == ["before1:niran", "before2", "cmd:niran", "after1", "after2"]


def test_after_invoke_runs_when_callback_raises():
    log = []

    @click.command()
    def failing_cmd():
        log.append("cmd")
        raise RuntimeError("boom")

    @failing_cmd.before_invoke
    def pre(ctx):
        log.append("before")

    @failing_cmd.after_invoke
    def post(ctx):
        log.append("after")

    runner = CliRunner()
    result = runner.invoke(failing_cmd, [])
    assert result.exit_code != 0
    assert isinstance(result.exception, RuntimeError)
    assert log == ["before", "cmd", "after"]


def test_before_invoke_exception_aborts_and_skips_callback():
    log = []

    @click.command()
    def guarded():
        log.append("cmd")

    @guarded.before_invoke
    def deny(ctx):
        log.append("deny")
        raise PermissionError("not allowed")

    runner = CliRunner()
    result = runner.invoke(guarded, [])
    assert result.exit_code == 1
    assert "Aborted!" in result.output
    assert log == ["deny"]

    # Non-standalone mode should surface click.Abort directly
    with pytest.raises(click.Abort):
        guarded.main([], standalone_mode=False)


def test_command_hooks_isolated_between_commands():
    from click.hooks import LifecycleHookRegistry

    log = []

    @click.command()
    def cmd_a():
        log.append("a")

    @click.command()
    def cmd_b():
        log.append("b")

    def hook_a(ctx):
        log.append("hook_a")

    def after_a(ctx):
        log.append("after_a")

    LifecycleHookRegistry.register_before(cmd_a, hook_a)
    LifecycleHookRegistry.register_after(cmd_a, after_a)

    assert len(cmd_a.before_hooks) == 1
    assert len(cmd_b.before_hooks) == 0
    assert LifecycleHookRegistry.count_hooks(cmd_a) == 2

    runner = CliRunner()
    runner.invoke(cmd_b, [])
    assert log == ["b"]

    runner.invoke(cmd_a, [])
    assert log == ["b", "hook_a", "a", "after_a"]
