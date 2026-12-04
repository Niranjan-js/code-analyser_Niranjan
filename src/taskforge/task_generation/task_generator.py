"""
task_generator.py
=================
Generates five distinct, architecture-grounded feature-development tasks
verified against the target repository's real AST + Architecture IR.

Key guarantees:
  - Every task's extension_point is verified to exist in ASTReport / ArchitectureIR
  - Every task passes strict 4-layer NoveltyChecker before acceptance
  - fail_to_pass_tests matches the exact pytest function names generated
  - Optional pluggable LLM adapter supported while remaining 100% deterministic offline
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from taskforge.repository_intelligence.intelligence_report import IntelligenceReport
from taskforge.repository_intelligence.repo_adapters import get_repository_adapter
from taskforge.task_generation.llm_adapter import BaseLLMAdapter, DeterministicOfflineAdapter
from taskforge.task_generation.multilang_catalog import (
    JSONCPP_TASK_TEMPLATES,
    ZOD_TASK_TEMPLATES,
)
from taskforge.task_generation.novelty_checker import NoveltyChecker
from taskforge.task_generation.task_spec import TaskSpec
from taskforge.testing_engine.feature_test_generator import get_feature_test_names

logger = logging.getLogger(__name__)


_CLICK_TASK_TEMPLATES: list[dict] = [
    {
        "task_id": "CLICK-001",
        "title": "Environment Variable Precedence Profiles",
        "description": (
            "Click currently supports binding environment variable names to parameters via "
            "`envvar` and `Context.auto_envvar_prefix`, but has no profile-aware lookup layer "
            "that lets a single environment selector (such as `MYAPP_PROFILE=production`) "
            "prioritize profile-prefixed environment variables over unprefixed defaults.\n\n"
            "Implement `click.precedence.PrecedenceProfile` (also exported as `click.PrecedenceProfile`) "
            "and integrate it with `click.Context` and `click.Option` / `click.Parameter`:\n"
            "  - `PrecedenceProfile(profile_env_var='MYAPP_PROFILE', prefix_separator='_', profile=None)` "
            "resolves `{ACTIVE_PROFILE}_{ENVVAR}` before falling back to `{ENVVAR}`.\n"
            "  - `Context` accepts `precedence_profile` (also via `context_settings`), inherits it in "
            "subcontexts, and records `ctx.meta['precedence_profile']` when an active profile is present.\n"
            "  - `Option.resolve_envvar_value` and `Parameter.resolve_envvar_value` consult the active "
            "profile for both explicit `envvar` and `auto_envvar_prefix` variables, supporting "
            "single values, `multiple=True`, and boolean flags."
        ),
        "feature_area": "option / environment variable resolution",
        "extension_point": "click.core.Option",
        "acceptance_criteria": [
            "Setting MYAPP_PROFILE=production causes PRODUCTION_PORT to take precedence over PORT",
            "Active profile name is stored in ctx.meta['precedence_profile']",
            "Falls back to unprefixed envvar when profile-prefixed variable is absent or empty",
            "Works across CliRunner invocations with auto_envvar_prefix, multiple=True, and flag options",
        ],
        "test_strategy": (
            "Use Click's CliRunner and monkeypatch.setenv to test profile precedence, fallback, "
            "auto_envvar_prefix, multi-value options, boolean flags, and ctx.meta['precedence_profile']."
        ),
        "target_modules": ["src/click/precedence.py"],
        "target_signatures": [
            ("Context", "precedence_profile"),
            ("Option", "resolve_profile"),
        ],
        "feature_keywords": ["PrecedenceProfile", "precedence_profile", "MYAPP_PROFILE"],
        "feature_symbols": ["PrecedenceProfile", "get_active_profile", "set_active_profile"],
        "difficulty": "medium",
        "estimated_loc": 115,
    },
    {
        "task_id": "CLICK-002",
        "title": "Reusable Command Configuration Presets",
        "description": (
            "Click provides `@click.option` and `@click.argument` decorators to attach parameters "
            "to individual commands, and `CommandCollection` to merge whole subcommands, but offers "
            "no built-in registry and decorator mechanism for capturing a named bundle of parameters "
            "and applying cloned copies across multiple commands.\n\n"
            "Implement `click.presets` (re-exporting `Preset`, `PresetConflictError`, `preset`, and "
            "`apply_preset` at the top-level `click` namespace and `click.decorators`):\n"
            "  - `@click.preset(name)` captures parameters attached to a stub callable into a named "
            "`Preset` instance.\n"
            "  - `@click.apply_preset(name)` attaches fresh cloned parameter instances to a decorated "
            "command callback or `Command`, and `apply_preset(cmd, name)` attaches them directly to "
            "an existing `Command` instance.\n"
            "  - Applying the same preset twice to one command or registering duplicate preset names "
            "raises `PresetConflictError`."
        ),
        "feature_area": "decorator / command composition",
        "extension_point": "click.decorators",
        "acceptance_criteria": [
            "@click.preset('auth') captures options and arguments from a stub function",
            "@click.apply_preset('auth') applies independent cloned options to multiple commands",
            "Preset options appear in --help output and parse values via CliRunner",
            "apply_preset(cmd, 'auth') attaches preset options to an already-created Command",
            "Applying a preset twice to the same command or registering duplicate names raises PresetConflictError",
        ],
        "test_strategy": (
            "Define presets with @click.preset, apply them to multiple @click.command targets, "
            "verify --help rendering, parameter isolation across commands, and PresetConflictError."
        ),
        "target_modules": ["src/click/presets.py"],
        "target_signatures": [
            ("Command", "apply_preset"),
        ],
        "feature_keywords": ["PresetConflictError", "apply_preset", "clear_registry"],
        "feature_symbols": ["Preset", "PresetConflictError", "preset", "apply_preset"],
        "difficulty": "medium",
        "estimated_loc": 125,
    },
    {
        "task_id": "CLICK-003",
        "title": "Structured Command Invocation Metadata",
        "description": (
            "Click tracks individual parameter sources internally via `ParameterSource` and stores "
            "only `info_name` on `Context`, without producing a structured, serializable record of "
            "each command invocation and parent-child subcommand lineage.\n\n"
            "Implement `click.invocation.InvocationRecord` (exported as `click.InvocationRecord`) "
            "and integrate it into `Context` and `Command.parse_args`:\n"
            "  - Every `Context` initializes `ctx.invocation_record` with `command_name`, UTC "
            "`invocation_time`, `pid`, unique UUID4 `invocation_id`, and `parent_invocation_id` "
            "linked automatically to `parent.invocation_record.invocation_id`.\n"
            "  - After parameter parsing in `Command.parse_args`, `ctx.invocation_record.invoked_params` "
            "maps each parsed parameter name to its normalized source ('cli', 'env', 'default', "
            "'default_map', or 'prompt').\n"
            "  - `InvocationRecord.to_dict()` produces a JSON-serializable summary dictionary."
        ),
        "feature_area": "context / invocation tracing",
        "extension_point": "click.core.Context",
        "acceptance_criteria": [
            "ctx.invocation_record is an InvocationRecord attached during Context creation",
            "invoked_params accurately reflects 'cli', 'env', and 'default' sources after parsing",
            "invocation_time is a timezone-aware UTC datetime and invocation_id is a valid UUID4 string",
            "Nested subcommand contexts link parent_invocation_id to their parent context's invocation_id",
            "record_param rejects invalid source names and to_dict() returns JSON-serializable output",
        ],
        "test_strategy": (
            "Invoke standalone commands and nested Group subcommands via CliRunner with CLI args, "
            "environment variables, and defaults, inspecting ctx.invocation_record."
        ),
        "target_modules": ["src/click/invocation.py"],
        "target_signatures": [
            ("Context", "invocation_record"),
        ],
        "feature_keywords": ["InvocationRecord", "invocation_record", "parent_invocation_id"],
        "feature_symbols": ["InvocationRecord"],
        "difficulty": "medium",
        "estimated_loc": 110,
    },
    {
        "task_id": "CLICK-004",
        "title": "Configurable Argument Normalization Hooks",
        "description": (
            "Click's `Context.token_normalize_func` normalizes option names, command names, and "
            "Choice keys, but Click provides no built-in per-parameter value normalization hook "
            "that transforms raw string input before `ParamType` conversion.\n\n"
            "Implement `click.normalizers` (exported as `click.normalizers`) and wire a "
            "`normalizer` parameter into `Parameter`, `Option`, and `Argument`:\n"
            "  - `click.normalizers` provides `strip`, `lower`, `upper`, `slugify`, and `chain(*fns)`.\n"
            "  - `Parameter(normalizer=...)` accepts a callable `str -> str` (forwarded by `Option` "
            "and `Argument`).\n"
            "  - In `Parameter.type_cast_value`, raw string values are normalized BEFORE `self.type` "
            "conversion runs (including `nargs > 1`, `nargs == -1`, and `multiple=True`)."
        ),
        "feature_area": "type system / argument value processing",
        "extension_point": "click.core.Parameter",
        "acceptance_criteria": [
            "click.option('--name', normalizer=click.normalizers.strip) strips input whitespace",
            "Normalizer runs before type conversion so click.INT parses '  42  ' into integer 42",
            "click.argument('slug', normalizer=chain(strip, slugify)) normalizes positional arguments",
            "Supports multiple=True and nargs > 1 parameter values",
            "click.normalizers provides strip, lower, upper, slugify, and chain helpers",
        ],
        "test_strategy": (
            "Invoke Click commands via CliRunner passing padded/mixed-case options, integer options, "
            "arguments, nargs>1, and multiple=True options with normalizer hooks."
        ),
        "target_modules": ["src/click/normalizers.py"],
        "target_signatures": [
            ("Parameter", "normalizer"),
            ("Option", "normalizer"),
            ("Argument", "normalizer"),
        ],
        "feature_keywords": ["click.normalizers", "_normalize_raw_value"],
        "feature_symbols": ["slugify", "chain_normalizers"],
        "difficulty": "easy",
        "estimated_loc": 95,
    },
    {
        "task_id": "CLICK-005",
        "title": "Command Execution Lifecycle Hooks",
        "description": (
            "`click.Group` supports `result_callback` for post-processing group results, but "
            "`click.Command` provides no general pre-execution and post-execution lifecycle hook "
            "API for individual commands.\n\n"
            "Implement `before_invoke` and `after_invoke` lifecycle hooks directly on `click.Command` "
            "(alongside a helper module `click.hooks`):\n"
            "  - `Command.__init__` initializes isolated `before_hooks` and `after_hooks` lists.\n"
            "  - `@cmd.before_invoke` and `@cmd.after_invoke` register callbacks taking `(ctx: Context)`.\n"
            "  - `Command.invoke` runs `before_hooks` in registration order prior to the command "
            "callback; raising an exception in a `before_invoke` hook raises `click.Abort` and skips "
            "the command callback.\n"
            "  - `after_hooks` always execute in registration order in a `finally` block even when "
            "the command callback raises an exception."
        ),
        "feature_area": "command lifecycle / extensibility",
        "extension_point": "click.core.Command",
        "acceptance_criteria": [
            "@cmd.before_invoke executes before cmd's callback and receives the active Context",
            "@cmd.after_invoke executes after cmd's callback, including when the callback raises",
            "Multiple before_invoke and after_invoke hooks execute strictly in registration order",
            "Raising an exception inside a before_invoke hook raises click.Abort and skips the callback",
            "Hooks registered on one Command instance do not leak into other Command instances",
        ],
        "test_strategy": (
            "Invoke decorated commands via CliRunner recording hook/callback order, exception handling, "
            "abort behavior, and multi-command isolation."
        ),
        "target_modules": ["src/click/hooks.py"],
        "target_signatures": [
            ("Command", "before_invoke"),
            ("Command", "after_invoke"),
            ("Command", "before_hooks"),
            ("Command", "after_hooks"),
        ],
        "feature_keywords": ["before_invoke", "after_invoke", "before_hooks", "after_hooks"],
        "feature_symbols": ["before_invoke", "after_invoke"],
        "difficulty": "hard",
        "estimated_loc": 110,
    },
]


class TaskGenerator:
    """
    Generates five distinct TaskSpec objects grounded in repository intelligence,
    verified against ArchitectureIR extension points and NoveltyChecker.
    """

    def __init__(
        self,
        intelligence: IntelligenceReport,
        repo_path: Path,
        workspace: Path,
        llm_adapter: BaseLLMAdapter | None = None,
    ) -> None:
        self.intelligence = intelligence
        self.repo_path = Path(repo_path).resolve()
        self.workspace = Path(workspace).resolve()
        self.llm_adapter = llm_adapter or DeterministicOfflineAdapter()
        self.repo_name = self.intelligence.baseline.repo_name
        lang = get_repository_adapter(self.repo_name).metadata.language
        self.novelty_checker = NoveltyChecker(self.repo_path, language=lang)

    def generate(self) -> list[TaskSpec]:
        base_commit = self.intelligence.baseline.full_sha
        repo_url = self.intelligence.baseline.repo_url
        ep_map = {
            ep["qualified_name"]: ep
            for ep in self.intelligence.arch_ir.extension_point_details
        }

        templates = {
            "click": _CLICK_TASK_TEMPLATES,
            "zod": ZOD_TASK_TEMPLATES,
            "jsoncpp": JSONCPP_TASK_TEMPLATES,
        }.get(self.repo_name, _CLICK_TASK_TEMPLATES)

        tasks: list[TaskSpec] = []
        novelty_results: list[dict] = []

        for template in templates:
            task_id = template["task_id"]
            ext_point = template["extension_point"]

            # 1. Verify extension point exists in real AST / Architecture IR
            ep_detail = ep_map.get(ext_point)
            if ep_detail is None:
                logger.error(
                    "[TaskGenerator] %s REJECTED — extension point %s not found in Architecture IR (%s)",
                    task_id, ext_point, sorted(ep_map.keys()),
                )
                novelty_results.append({
                    "task_id": task_id,
                    "is_novel": False,
                    "confidence": 0.0,
                    "verdict": f"REJECTED_MISSING_EXTENSION_POINT ({ext_point})",
                    "evidence_for": [],
                    "evidence_against": [f"Extension point {ext_point} absent in ASTReport"],
                })
                continue

            # 2. Exact pytest test function names from FeatureTestGenerator (single source of truth)
            test_names = get_feature_test_names(task_id)

            # 3. Run real 5-layer AST + semantic novelty verification against baseline source
            novelty = self.novelty_checker.check(
                task_id=task_id,
                feature_keywords=template["feature_keywords"],
                feature_symbols=template["feature_symbols"],
                test_names=test_names,
                target_modules=template.get("target_modules"),
                target_signatures=template.get("target_signatures"),
                concept_text=f"{template['title']}\n{template['feature_area']}\n{template['description']}",
            )
            novelty_results.append({
                "task_id": task_id,
                "is_novel": novelty.is_novel,
                "confidence": novelty.confidence,
                "verdict": novelty.verdict,
                "evidence_for": novelty.evidence_for_novelty,
                "evidence_against": novelty.evidence_against_novelty,
                "checks": novelty.checks,
            })

            if not novelty.is_novel:
                logger.warning(
                    "[TaskGenerator] %s REJECTED — failed novelty verification: %s",
                    task_id, novelty.evidence_against_novelty,
                )
                continue

            spec = TaskSpec(
                task_id=task_id,
                title=template["title"],
                description=template["description"],
                feature_area=template["feature_area"],
                extension_point=ext_point,
                acceptance_criteria=template["acceptance_criteria"],
                test_strategy=template["test_strategy"],
                novelty_evidence=novelty.evidence_for_novelty,
                difficulty=template["difficulty"],
                estimated_loc=template["estimated_loc"],
                base_commit=base_commit,
                repo_url=repo_url,
                fail_to_pass_tests=test_names,
                pass_to_pass_tests=[],
                archify_grounding={
                    "file_path": ep_detail["file_path"],
                    "lineno": ep_detail["lineno"],
                    "hook_methods": ep_detail["hook_methods"],
                    "init_params": ep_detail["init_params"],
                    "llm_adapter": self.llm_adapter.name,
                },
            )
            tasks.append(spec)
            logger.info(
                "[TaskGenerator] %s ACCEPTED — %s (grounded at %s:%s)",
                spec.task_id, spec.title, ep_detail["file_path"], ep_detail["lineno"],
            )

        self._persist(tasks, novelty_results)
        logger.info("[TaskGenerator] Generated %d verified tasks.", len(tasks))
        return tasks

    def _persist(self, tasks: list[TaskSpec], novelty_results: list[dict]) -> None:
        tasks_data = [t.model_dump() for t in tasks]
        out_tasks = self.workspace / "generated_tasks.json"
        out_tasks.write_text(json.dumps(tasks_data, indent=2), encoding="utf-8")

        out_novelty = self.workspace / "novelty_verification.json"
        out_novelty.write_text(json.dumps(novelty_results, indent=2), encoding="utf-8")
        logger.info("[TaskGenerator] Saved %s and %s", out_tasks, out_novelty)
