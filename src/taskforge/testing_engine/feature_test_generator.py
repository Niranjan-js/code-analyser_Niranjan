"""
feature_test_generator.py
=========================
Generates genuine, end-to-end pytest feature tests for each TaskSpec.

Every test suite:
  - Uses real Click APIs (CliRunner, @click.command, @click.group, @click.option, etc.)
  - Is valid Python cleanly collected by pytest
  - FAILS genuinely on unmodified Click 8.5.1 (NOP = 0.0)
  - PASSES 100% after the task's reference.patch is applied (ORACLE = 1.0)
  - Exposes get_feature_test_names(task_id) via ast.parse so fail_to_pass.json
    is ALWAYS 100% synchronized with actual test functions in the test file.
"""

from __future__ import annotations

import ast
import logging
import re
import textwrap
from pathlib import Path

from taskforge.task_generation.multilang_catalog import (
    JSONCPP_FEATURE_TESTS,
    ZOD_FEATURE_TESTS,
)
from taskforge.task_generation.task_spec import TaskSpec
from taskforge.utils.tooling import write_lf_text

logger = logging.getLogger(__name__)


_FEATURE_TESTS: dict[str, str] = {
    "CLICK-001": textwrap.dedent("""\
        \"\"\"
        Feature tests for CLICK-001: Environment Variable Precedence Profiles.
        Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
        \"\"\"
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
    """),

    "CLICK-002": textwrap.dedent("""\
        \"\"\"
        Feature tests for CLICK-002: Reusable Command Configuration Presets.
        Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
        \"\"\"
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
    """),

    "CLICK-003": textwrap.dedent("""\
        \"\"\"
        Feature tests for CLICK-003: Structured Command Invocation Metadata.
        Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
        \"\"\"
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
    """),

    "CLICK-004": textwrap.dedent("""\
        \"\"\"
        Feature tests for CLICK-004: Configurable Argument Normalization Hooks.
        Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
        \"\"\"
        from __future__ import annotations

        import click
        from click.testing import CliRunner


        def test_option_normalizer_before_type_conversion():
            from click import normalizers

            @click.command()
            @click.option("--name", normalizer=normalizers.chain(normalizers.strip, normalizers.lower))
            @click.option("--count", type=int, normalizer=normalizers.strip)
            def cli(name, count):
                click.echo(f"{name}|{count + 1}")

            runner = CliRunner()
            result = runner.invoke(cli, ["--name", "  ALICE  ", "--count", "  41  "])
            assert result.exit_code == 0, result.output
            assert result.output.strip() == "alice|42"


        def test_argument_normalizer_and_slugify():
            from click import normalizers

            @click.command()
            @click.argument("slug", normalizer=normalizers.chain(normalizers.strip, normalizers.slugify))
            def publish(slug):
                click.echo(slug)

            runner = CliRunner()
            result = runner.invoke(publish, ["  My New Feature!  "])
            assert result.exit_code == 0, result.output
            assert result.output.strip() == "my-new-feature"


        def test_normalizer_with_multiple_and_nargs():
            from click import normalizers

            @click.command()
            @click.option("--tag", multiple=True, normalizer=normalizers.upper)
            @click.argument("pair", nargs=2, normalizer=normalizers.strip)
            def tagger(tag, pair):
                click.echo(f"{','.join(tag)}|{pair[0]}:{pair[1]}")

            runner = CliRunner()
            result = runner.invoke(tagger, ["--tag", "dev", "--tag", "qa", "  foo ", " bar  "])
            assert result.exit_code == 0, result.output
            assert result.output.strip() == "DEV,QA|foo:bar"


        def test_builtin_normalizer_functions():
            from click import normalizers

            assert normalizers.strip("  hello  ") == "hello"
            assert normalizers.lower("HeLLo") == "hello"
            assert normalizers.upper("hello") == "HELLO"
            assert normalizers.slugify("Café & Bar 2026!") == "cafe-bar-2026"
    """),

    "CLICK-005": textwrap.dedent("""\
        \"\"\"
        Feature tests for CLICK-005: Command Execution Lifecycle Hooks.
        Fails on unmodified Click 8.5.1 (NOP); passes with reference patch (ORACLE).
        \"\"\"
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
    """),
}


def get_feature_test_names(task_id: str) -> list[str]:
    """Extract exact test names from Python, TypeScript (Vitest), or C++ templates."""
    if task_id in _FEATURE_TESTS:
        tree = ast.parse(_FEATURE_TESTS[task_id])
        return [
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        ]
    if task_id in ZOD_FEATURE_TESTS:
        return re.findall(r'test\(["\']([^"\']+)["\']', ZOD_FEATURE_TESTS[task_id])
    if task_id in JSONCPP_FEATURE_TESTS:
        return [f"{task_id.lower().replace('-', '_')}_cpp_contract"]
    return []


class FeatureTestGenerator:
    """Generates feature test files (.py, .test.ts, .cpp) for each TaskSpec."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def generate_all(self, tasks: list[TaskSpec]) -> dict[str, Path]:
        results: dict[str, Path] = {}
        for task in tasks:
            path = self._generate(task)
            if path:
                results[task.task_id] = path
        return results

    def _generate(self, task: TaskSpec) -> Path | None:
        tid = task.task_id
        slug = tid.lower().replace("-", "_")
        if tid in _FEATURE_TESTS:
            code = _FEATURE_TESTS[tid]
            out = self.workspace / f"test_{slug}_feature.py"
        elif tid in ZOD_FEATURE_TESTS:
            code = ZOD_FEATURE_TESTS[tid]
            out = self.workspace / f"test_{slug}_feature.test.ts"
        elif tid in JSONCPP_FEATURE_TESTS:
            code = JSONCPP_FEATURE_TESTS[tid]
            out = self.workspace / f"test_{slug}_feature.cpp"
        else:
            logger.warning("[FeatureTestGenerator] No test template for %s", tid)
            return None
        write_lf_text(out, code)
        logger.info("[FeatureTestGenerator] Feature test written: %s", out)
        return out
