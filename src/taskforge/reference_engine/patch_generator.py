"""
patch_generator.py
==================
Generates real, unified diff patches against Click 8.5.1 in isolated git worktrees.

Every patch:
  - Targets Click's actual `src/click/` layout
  - Wires directly into Click's core classes (`Context`, `Command`, `Parameter`, `Option`, `Argument`, `decorators`)
  - Preserves Click's `tests/test_imports.py` (`ALLOWED_IMPORTS`) and `filterwarnings = ["error"]`
  - Uses UNIX LF line endings so `git apply` works identically on Windows and Linux Docker
"""

from __future__ import annotations

import logging
import shutil
import textwrap
from pathlib import Path

from taskforge.task_generation.multilang_catalog import (
    JSONCPP_NEW_FILES,
    ZOD_NEW_FILES,
)
from taskforge.task_generation.task_spec import TaskSpec
from taskforge.utils.tooling import run_git, write_lf_text

logger = logging.getLogger(__name__)


def _replace_exact(text: str, anchor: str, replacement: str, label: str) -> str:
    if anchor not in text:
        raise RuntimeError(f"Patch anchor not found for {label}:\n{anchor[:160]}")
    if text.count(anchor) != 1:
        raise RuntimeError(f"Patch anchor matched multiple times ({text.count(anchor)}) for {label}")
    return text.replace(anchor, replacement, 1)


# ---------------------------------------------------------------------------
# New modules per task (all compliant with Click 8.5.1 test_light_imports)
# ---------------------------------------------------------------------------

_NEW_FILES: dict[str, dict[str, str]] = {
    "CLICK-001": {
        "src/click/precedence.py": textwrap.dedent("""\
            from __future__ import annotations

            import os
            import typing as t


            class PrecedenceProfile:
                \"\"\"Resolves environment variables using an active profile prefix before
                falling back to the unprefixed variable name.
                \"\"\"

                def __init__(
                    self,
                    profile_env_var: str = "MYAPP_PROFILE",
                    prefix_separator: str = "_",
                    profile: str | None = None,
                ) -> None:
                    self.profile_env_var = profile_env_var
                    self.prefix_separator = prefix_separator
                    self._explicit_profile = profile

                @property
                def active_profile(self) -> str | None:
                    raw = (
                        self._explicit_profile
                        if self._explicit_profile is not None
                        else os.environ.get(self.profile_env_var, "")
                    )
                    cleaned = raw.strip().upper()
                    return cleaned or None

                def candidate_names(self, env_var_name: str) -> tuple[str, ...]:
                    profile = self.active_profile
                    if profile:
                        prefixed = f"{profile}{self.prefix_separator}{env_var_name}"
                        return (prefixed, env_var_name)
                    return (env_var_name,)

                def resolve(self, env_var_name: str) -> str | None:
                    for key in self.candidate_names(env_var_name):
                        val = os.environ.get(key)
                        if val:
                            return val
                    return None

                def __repr__(self) -> str:
                    return (
                        f"PrecedenceProfile(profile_env_var={self.profile_env_var!r}, "
                        f"active_profile={self.active_profile!r})"
                    )


            _default_profile: PrecedenceProfile | None = None


            def get_active_profile() -> PrecedenceProfile | None:
                return _default_profile


            def set_active_profile(profile: PrecedenceProfile | None) -> None:
                global _default_profile
                _default_profile = profile
        """),
    },
    "CLICK-002": {
        "src/click/presets.py": textwrap.dedent("""\
            from __future__ import annotations

            import typing as t

            if t.TYPE_CHECKING:
                from .core import Command
                from .core import Parameter


            class PresetConflictError(Exception):
                \"\"\"Raised when a preset name collides or is applied twice to one target.\"\"\"


            def _clone_param(param: Parameter) -> Parameter:
                import copy

                return copy.deepcopy(param)


            class Preset:
                \"\"\"Reusable named bundle of Click Option and Argument definitions.\"\"\"

                _registry: dict[str, Preset] = {}

                def __init__(self, name: str) -> None:
                    if not name or not isinstance(name, str):
                        raise ValueError("Preset name must be a non-empty string.")
                    if name in Preset._registry:
                        raise PresetConflictError(f"Preset {name!r} is already registered.")
                    self.name = name
                    self._params: list[Parameter] = []
                    Preset._registry[name] = self

                def include(self, func: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
                    from .core import Command

                    if isinstance(func, Command):
                        # Command.params are stored top-down; reverse so decorator order matches.
                        self._params.extend(_clone_param(p) for p in reversed(func.params))
                        return func

                    click_params = getattr(func, "__click_params__", None)
                    if click_params:
                        self._params.extend(_clone_param(p) for p in click_params)
                    return func

                def apply(self, target: t.Any) -> t.Any:
                    from .core import Command

                    applied: set[str] = getattr(target, "_click_applied_presets", set())
                    if self.name in applied:
                        target_name = getattr(target, "name", None) or getattr(
                            target, "__name__", repr(target)
                        )
                        raise PresetConflictError(
                            f"Preset {self.name!r} is already applied to {target_name!r}."
                        )
                    new_applied = set(applied)
                    new_applied.add(self.name)
                    setattr(target, "_click_applied_presets", new_applied)

                    if isinstance(target, Command):
                        existing = {p.name for p in target.params}
                        for param in reversed(self._params):
                            cloned = _clone_param(param)
                            if cloned.name not in existing:
                                target.params.append(cloned)
                        return target

                    if not hasattr(target, "__click_params__"):
                        target.__click_params__ = []
                    target.__click_params__.extend(_clone_param(p) for p in self._params)
                    return target

                @classmethod
                def get(cls, name: str) -> Preset:
                    if name not in cls._registry:
                        raise KeyError(f"No preset named {name!r} is registered.")
                    return cls._registry[name]

                @classmethod
                def clear_registry(cls) -> None:
                    cls._registry.clear()


            def preset(name: str) -> t.Callable[[t.Callable[..., t.Any]], t.Callable[..., t.Any]]:
                \"\"\"Decorator factory that registers a Preset from a stub function's parameters.\"\"\"
                p = Preset(name)

                def decorator(func: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
                    return p.include(func)

                return decorator


            def apply_preset(cmd_or_name: t.Any, name: str | None = None) -> t.Any:
                \"\"\"Either a decorator ``@apply_preset('auth')`` or ``apply_preset(cmd, 'auth')``.\"\"\"
                if name is not None:
                    return Preset.get(name).apply(cmd_or_name)

                preset_name = cmd_or_name

                def decorator(target: t.Any) -> t.Any:
                    return Preset.get(preset_name).apply(target)

                return decorator
        """),
    },
    "CLICK-003": {
        "src/click/invocation.py": textwrap.dedent("""\
            from __future__ import annotations

            import os
            import uuid
            from datetime import datetime
            from datetime import timezone


            VALID_SOURCES = ("cli", "env", "default", "default_map", "prompt")


            class InvocationRecord:
                \"\"\"Structured metadata describing a single Click command invocation.\"\"\"

                def __init__(
                    self,
                    command_name: str,
                    invoked_params: dict[str, str] | None = None,
                    invocation_time: datetime | None = None,
                    pid: int | None = None,
                    invocation_id: str | None = None,
                    parent_invocation_id: str | None = None,
                ) -> None:
                    self.command_name = command_name
                    self.invoked_params: dict[str, str] = dict(invoked_params or {})
                    self.invocation_time: datetime = invocation_time or datetime.now(timezone.utc)
                    self.pid: int = os.getpid() if pid is None else pid
                    self.invocation_id: str = invocation_id or str(uuid.uuid4())
                    self.parent_invocation_id: str | None = parent_invocation_id

                def record_param(self, name: str, source: str) -> None:
                    if source not in VALID_SOURCES:
                        raise ValueError(
                            f"Invalid parameter source {source!r}; expected one of {VALID_SOURCES}."
                        )
                    self.invoked_params[name] = source

                def to_dict(self) -> dict[str, object]:
                    return {
                        "command_name": self.command_name,
                        "invoked_params": dict(self.invoked_params),
                        "invocation_time": self.invocation_time.isoformat(),
                        "pid": self.pid,
                        "invocation_id": self.invocation_id,
                        "parent_invocation_id": self.parent_invocation_id,
                    }

                def __repr__(self) -> str:
                    return (
                        f"InvocationRecord(command_name={self.command_name!r}, "
                        f"invocation_id={self.invocation_id!r}, "
                        f"invoked_params={self.invoked_params!r})"
                    )
        """),
    },
    "CLICK-004": {
        "src/click/normalizers.py": textwrap.dedent("""\
            from __future__ import annotations

            import re
            import typing as t

            Normalizer = t.Callable[[str], str]


            def strip(value: str) -> str:
                \"\"\"Strip leading and trailing whitespace.\"\"\"
                return value.strip()


            def lower(value: str) -> str:
                \"\"\"Convert string to lowercase.\"\"\"
                return value.lower()


            def upper(value: str) -> str:
                \"\"\"Convert string to uppercase.\"\"\"
                return value.upper()


            def slugify(value: str) -> str:
                \"\"\"Normalize string into a lowercase ASCII hyphenated slug.\"\"\"
                import unicodedata

                normalized = unicodedata.normalize("NFKD", value)
                ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
                cleaned = re.sub(r"[^\\w\\s-]", "", ascii_text).strip().lower()
                return re.sub(r"[\\s_-]+", "-", cleaned)


            def chain(*normalizers: Normalizer) -> Normalizer:
                \"\"\"Compose multiple normalizer callables left-to-right.\"\"\"

                def _chained(value: str) -> str:
                    result = value
                    for fn in normalizers:
                        result = fn(result)
                    return result

                return _chained
        """),
    },
    "CLICK-005": {
        "src/click/hooks.py": textwrap.dedent("""\
            from __future__ import annotations

            import typing as t

            if t.TYPE_CHECKING:
                from .core import Command
                from .core import Context


            class LifecycleHookRegistry:
                \"\"\"Utility helpers for inspecting and registering Command lifecycle hooks.\"\"\"

                @staticmethod
                def register_before(
                    cmd: Command, hook: t.Callable[[Context], t.Any]
                ) -> t.Callable[[Context], t.Any]:
                    return cmd.before_invoke(hook)

                @staticmethod
                def register_after(
                    cmd: Command, hook: t.Callable[[Context], t.Any]
                ) -> t.Callable[[Context], t.Any]:
                    return cmd.after_invoke(hook)

                @staticmethod
                def count_hooks(cmd: Command) -> int:
                    return len(cmd.before_hooks) + len(cmd.after_hooks)
        """),
    },
}


# ---------------------------------------------------------------------------
# Anchored source edits to real Click 8.5.1 files
# ---------------------------------------------------------------------------

def _apply_task_edits(task_id: str, worktree: Path) -> None:
    # 1. Write new files
    for rel_path, content in _NEW_FILES[task_id].items():
        write_lf_text(worktree / rel_path, content)

    init_path = worktree / "src" / "click" / "__init__.py"
    core_path = worktree / "src" / "click" / "core.py"
    dec_path = worktree / "src" / "click" / "decorators.py"

    init_src = init_path.read_text(encoding="utf-8")
    core_src = core_path.read_text(encoding="utf-8")
    dec_src = dec_path.read_text(encoding="utf-8")

    if task_id == "CLICK-001":
        init_src = _replace_exact(
            init_src,
            "from .globals import get_current_context as get_current_context\n",
            (
                "from .globals import get_current_context as get_current_context\n"
                "from .precedence import PrecedenceProfile as PrecedenceProfile\n"
            ),
            "CLICK-001 __init__.py",
        )
        core_src = _replace_exact(
            core_src,
            "from .parser import _split_opt\n",
            (
                "from .parser import _split_opt\n"
                "from .precedence import get_active_profile\n"
                "from .precedence import PrecedenceProfile\n"
            ),
            "CLICK-001 core imports",
        )
        core_src = _replace_exact(
            core_src,
            "        color: bool | None = None,\n        show_default: bool | None = None,\n    ) -> None:\n",
            (
                "        color: bool | None = None,\n"
                "        show_default: bool | None = None,\n"
                "        precedence_profile: PrecedenceProfile | str | None = None,\n"
                "    ) -> None:\n"
            ),
            "CLICK-001 Context.__init__ sig",
        )
        core_src = _replace_exact(
            core_src,
            "        self._param_default_explicit = {}\n        self._exit_stack = ExitStack()\n",
            (
                "        self._param_default_explicit = {}\n"
                "        self._exit_stack = ExitStack()\n"
                "        if isinstance(precedence_profile, str):\n"
                "            precedence_profile = PrecedenceProfile(profile=precedence_profile)\n"
                "        elif precedence_profile is None and parent is not None:\n"
                "            precedence_profile = getattr(parent, 'precedence_profile', None)\n"
                "        self.precedence_profile: PrecedenceProfile | None = precedence_profile\n"
                "        if (\n"
                "            self.precedence_profile is not None\n"
                "            and self.precedence_profile.active_profile is not None\n"
                "        ):\n"
                "            self._meta['precedence_profile'] = self.precedence_profile.active_profile\n"
            ),
            "CLICK-001 Context.__init__ body",
        )
        core_src = _replace_exact(
            core_src,
            "        if isinstance(self.envvar, str):\n"
            "            rv = os.environ.get(self.envvar)\n\n"
            "            if rv:\n"
            "                return rv\n"
            "        else:\n"
            "            for envvar in self.envvar:\n"
            "                rv = os.environ.get(envvar)\n\n"
            "                # Return the first non-empty value of the list of environment variables.\n"
            "                if rv:\n"
            "                    return rv\n",
            (
                "        profile = getattr(ctx, 'precedence_profile', None) or get_active_profile()\n"
                "        if isinstance(self.envvar, str):\n"
                "            rv = profile.resolve(self.envvar) if profile else os.environ.get(self.envvar)\n\n"
                "            if rv:\n"
                "                return rv\n"
                "        else:\n"
                "            for envvar in self.envvar:\n"
                "                rv = profile.resolve(envvar) if profile else os.environ.get(envvar)\n\n"
                "                # Return the first non-empty value of the list of environment variables.\n"
                "                if rv:\n"
                "                    return rv\n"
            ),
            "CLICK-001 Parameter.resolve_envvar_value",
        )
        core_src = _replace_exact(
            core_src,
            "        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:\n"
            "            envvar = f\"{ctx.auto_envvar_prefix}_{self.name.upper()}\"\n"
            "            rv = os.environ.get(envvar)\n\n"
            "            if rv:\n"
            "                return rv\n",
            (
                "        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:\n"
                "            envvar = f\"{ctx.auto_envvar_prefix}_{self.name.upper()}\"\n"
                "            profile = getattr(ctx, 'precedence_profile', None) or get_active_profile()\n"
                "            rv = profile.resolve(envvar) if profile else os.environ.get(envvar)\n\n"
                "            if rv:\n"
                "                return rv\n"
            ),
            "CLICK-001 Option.resolve_envvar_value",
        )
        write_lf_text(init_path, init_src)
        write_lf_text(core_path, core_src)

    elif task_id == "CLICK-002":
        init_src = _replace_exact(
            init_src,
            "from .decorators import version_option as version_option\n",
            (
                "from .decorators import version_option as version_option\n"
                "from .presets import apply_preset as apply_preset\n"
                "from .presets import preset as preset\n"
                "from .presets import Preset as Preset\n"
                "from .presets import PresetConflictError as PresetConflictError\n"
            ),
            "CLICK-002 __init__.py",
        )
        dec_src = _replace_exact(
            dec_src,
            "from .utils import echo\n",
            (
                "from .presets import apply_preset as apply_preset\n"
                "from .presets import preset as preset\n"
                "from .utils import echo\n"
            ),
            "CLICK-002 decorators.py",
        )
        write_lf_text(init_path, init_src)
        write_lf_text(dec_path, dec_src)

    elif task_id == "CLICK-003":
        init_src = _replace_exact(
            init_src,
            "from .globals import get_current_context as get_current_context\n",
            (
                "from .globals import get_current_context as get_current_context\n"
                "from .invocation import InvocationRecord as InvocationRecord\n"
            ),
            "CLICK-003 __init__.py",
        )
        core_src = _replace_exact(
            core_src,
            "from .globals import push_context\n",
            (
                "from .globals import push_context\n"
                "from .invocation import InvocationRecord\n"
            ),
            "CLICK-003 core imports",
        )
        core_src = _replace_exact(
            core_src,
            "        self._param_default_explicit = {}\n        self._exit_stack = ExitStack()\n",
            (
                "        self._param_default_explicit = {}\n"
                "        self._exit_stack = ExitStack()\n"
                "        parent_inv = getattr(parent, 'invocation_record', None) if parent is not None else None\n"
                "        self.invocation_record = InvocationRecord(\n"
                "            command_name=self.info_name or self.command.name or '',\n"
                "            parent_invocation_id=parent_inv.invocation_id if parent_inv is not None else None,\n"
                "        )\n"
            ),
            "CLICK-003 Context.__init__",
        )
        core_src = _replace_exact(
            core_src,
            "        ctx.args = args\n        ctx._opt_prefixes.update(parser._opt_prefixes)\n        return args\n",
            (
                "        ctx.args = args\n"
                "        ctx._opt_prefixes.update(parser._opt_prefixes)\n"
                "        _source_map = {\n"
                "            ParameterSource.COMMANDLINE: 'cli',\n"
                "            ParameterSource.ENVIRONMENT: 'env',\n"
                "            ParameterSource.DEFAULT_MAP: 'default_map',\n"
                "            ParameterSource.DEFAULT: 'default',\n"
                "            ParameterSource.PROMPT: 'prompt',\n"
                "        }\n"
                "        for pname, psource in ctx._parameter_source.items():\n"
                "            if pname != _HELP_OPTION_STORAGE_NAME and psource in _source_map:\n"
                "                ctx.invocation_record.record_param(pname, _source_map[psource])\n"
                "        return args\n"
            ),
            "CLICK-003 Command.parse_args",
        )
        write_lf_text(init_path, init_src)
        write_lf_text(core_path, core_src)

    elif task_id == "CLICK-004":
        init_src = _replace_exact(
            init_src,
            "from .globals import get_current_context as get_current_context\n",
            (
                "from . import normalizers as normalizers\n"
                "from .globals import get_current_context as get_current_context\n"
            ),
            "CLICK-004 __init__.py",
        )
        core_src = _replace_exact(
            core_src,
            "        deprecated: bool | str = False,\n        help: str | None = None,\n    ) -> None:\n",
            (
                "        deprecated: bool | str = False,\n"
                "        help: str | None = None,\n"
                "        normalizer: t.Callable[[str], str] | None = None,\n"
                "    ) -> None:\n"
            ),
            "CLICK-004 Parameter.__init__ sig",
        )
        core_src = _replace_exact(
            core_src,
            "        self._custom_shell_complete = shell_complete\n        self.deprecated = deprecated\n",
            (
                "        self._custom_shell_complete = shell_complete\n"
                "        self.deprecated = deprecated\n"
                "        self.normalizer = normalizer\n"
            ),
            "CLICK-004 Parameter.__init__ body",
        )
        core_src = _replace_exact(
            core_src,
            "        if self.nargs == 1 or self.type.is_composite:\n\n"
            "            def convert(value: t.Any) -> t.Any:\n"
            "                return self.type(value, param=self, ctx=ctx)\n\n"
            "        elif self.nargs == -1:\n\n"
            "            def convert(value: t.Any) -> t.Any:  # tuple[t.Any, ...]\n"
            "                return tuple(self.type(x, self, ctx) for x in check_iter(value))\n\n"
            "        else:  # nargs > 1\n\n"
            "            def convert(value: t.Any) -> t.Any:  # tuple[t.Any, ...]\n"
            "                value = tuple(check_iter(value))\n\n"
            "                if len(value) != self.nargs:\n"
            "                    raise BadParameter(\n"
            "                        ngettext(\n"
            "                            \"Takes {nargs} values but 1 was given.\",\n"
            "                            \"Takes {nargs} values but {len} were given.\",\n"
            "                            len(value),\n"
            "                        ).format(nargs=self.nargs, len=len(value)),\n"
            "                        ctx=ctx,\n"
            "                        param=self,\n"
            "                    )\n\n"
            "                return tuple(self.type(x, self, ctx) for x in value)\n",
            (
                "        def _norm(val: t.Any) -> t.Any:\n"
                "            if self.normalizer is None:\n"
                "                return val\n"
                "            if isinstance(val, str):\n"
                "                return self.normalizer(val)\n"
                "            if isinstance(val, tuple):\n"
                "                return tuple(self.normalizer(el) if isinstance(el, str) else el for el in val)\n"
                "            return val\n\n"
                "        if self.nargs == 1 or self.type.is_composite:\n\n"
                "            def convert(value: t.Any) -> t.Any:\n"
                "                return self.type(_norm(value), param=self, ctx=ctx)\n\n"
                "        elif self.nargs == -1:\n\n"
                "            def convert(value: t.Any) -> t.Any:  # tuple[t.Any, ...]\n"
                "                return tuple(self.type(_norm(x), self, ctx) for x in check_iter(value))\n\n"
                "        else:  # nargs > 1\n\n"
                "            def convert(value: t.Any) -> t.Any:  # tuple[t.Any, ...]\n"
                "                value = tuple(check_iter(value))\n\n"
                "                if len(value) != self.nargs:\n"
                "                    raise BadParameter(\n"
                "                        ngettext(\n"
                "                            \"Takes {nargs} values but 1 was given.\",\n"
                "                            \"Takes {nargs} values but {len} were given.\",\n"
                "                            len(value),\n"
                "                        ).format(nargs=self.nargs, len=len(value)),\n"
                "                        ctx=ctx,\n"
                "                        param=self,\n"
                "                    )\n\n"
                "                return tuple(self.type(_norm(x), self, ctx) for x in value)\n"
            ),
            "CLICK-004 Parameter.type_cast_value",
        )
        write_lf_text(init_path, init_src)
        write_lf_text(core_path, core_src)

    elif task_id == "CLICK-005":
        core_src = _replace_exact(
            core_src,
            "        self.hidden = hidden\n        self.deprecated = deprecated\n",
            (
                "        self.hidden = hidden\n"
                "        self.deprecated = deprecated\n"
                "        self.before_hooks: list[t.Callable[[Context], t.Any]] = []\n"
                "        self.after_hooks: list[t.Callable[[Context], t.Any]] = []\n"
            ),
            "CLICK-005 Command.__init__",
        )
        core_src = _replace_exact(
            core_src,
            "    def invoke(self, ctx: Context) -> t.Any:\n"
            "        \"\"\"Given a context, this invokes the attached callback (if it exists)\n"
            "        in the right way.\n"
            "        \"\"\"\n"
            "        if self.deprecated:\n"
            "            message = _(\n"
            "                \"DeprecationWarning: The command {name!r} is deprecated.{extra_message}\"\n"
            "            ).format(\n"
            "                name=self.name,\n"
            "                extra_message=_format_deprecated_suffix(self.deprecated),\n"
            "            )\n"
            "            echo(style(message, fg=\"red\"), err=True)\n\n"
            "        if self.callback is not None:\n"
            "            return ctx.invoke(self.callback, **ctx.params)\n",
            (
                "    def before_invoke(self, func: F) -> F:\n"
                "        \"\"\"Register a callback to execute before :meth:`invoke` runs.\"\"\"\n"
                "        self.before_hooks.append(func)\n"
                "        return func\n\n"
                "    def after_invoke(self, func: F) -> F:\n"
                "        \"\"\"Register a callback to execute after :meth:`invoke` finishes.\"\"\"\n"
                "        self.after_hooks.append(func)\n"
                "        return func\n\n"
                "    def invoke(self, ctx: Context) -> t.Any:\n"
                "        \"\"\"Given a context, this invokes the attached callback (if it exists)\n"
                "        in the right way.\n"
                "        \"\"\"\n"
                "        for hook in self.before_hooks:\n"
                "            try:\n"
                "                hook(ctx)\n"
                "            except Abort:\n"
                "                raise\n"
                "            except Exception as exc:\n"
                "                raise Abort() from exc\n\n"
                "        try:\n"
                "            if self.deprecated:\n"
                "                message = _(\n"
                "                    \"DeprecationWarning: The command {name!r} is deprecated.{extra_message}\"\n"
                "                ).format(\n"
                "                    name=self.name,\n"
                "                    extra_message=_format_deprecated_suffix(self.deprecated),\n"
                "                )\n"
                "                echo(style(message, fg=\"red\"), err=True)\n\n"
                "            if self.callback is not None:\n"
                "                return ctx.invoke(self.callback, **ctx.params)\n"
                "        finally:\n"
                "            for hook in self.after_hooks:\n"
                "                hook(ctx)\n"
            ),
            "CLICK-005 Command.invoke",
        )
        write_lf_text(core_path, core_src)


def _apply_zod_task_edits(task_id: str, worktree_dir: Path) -> None:
    files_map = ZOD_NEW_FILES[task_id]
    export_lines: list[str] = []
    for rel_path, content in files_map.items():
        target = worktree_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        write_lf_text(target, content)
        mod_rel = "./" + rel_path.removeprefix("src/").removesuffix(".ts")
        export_lines.append(f'export * from "{mod_rel}";')

    ext_path = worktree_dir / "src" / "external.ts"
    ext_src = ext_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    anchor = 'export * from "./ZodError";'
    ext_src = _replace_exact(
        ext_src,
        anchor,
        anchor + "\n" + "\n".join(export_lines),
        f"{task_id} src/external.ts",
    )
    write_lf_text(ext_path, ext_src)


def _apply_jsoncpp_task_edits(task_id: str, worktree_dir: Path) -> None:
    files_map = JSONCPP_NEW_FILES[task_id]
    new_headers: list[str] = []
    new_sources: list[str] = []
    for rel_path, content in files_map.items():
        target = worktree_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        write_lf_text(target, content)
        if rel_path.startswith("include/json/") and rel_path.endswith(".h"):
            new_headers.append(rel_path.removeprefix("include/json/"))
        elif rel_path.startswith("src/lib_json/") and rel_path.endswith(".cpp"):
            new_sources.append(rel_path.removeprefix("src/lib_json/"))

    json_h = worktree_dir / "include" / "json" / "json.h"
    h_src = json_h.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    h_anchor = '#include "writer.h"'
    h_inc = "\n".join(f'#include "{hdr}"' for hdr in new_headers)
    h_src = _replace_exact(h_src, h_anchor, f"{h_anchor}\n{h_inc}", f"{task_id} include/json/json.h")
    write_lf_text(json_h, h_src)

    cm_path = worktree_dir / "src" / "lib_json" / "CMakeLists.txt"
    cm_src = cm_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    hdr_anchor = "${JSONCPP_INCLUDE_DIR}/json/assertions.h"
    hdr_add = "\n".join(f"    ${{JSONCPP_INCLUDE_DIR}}/json/{hdr}" for hdr in new_headers)
    cm_src = _replace_exact(cm_src, hdr_anchor, f"{hdr_anchor}\n{hdr_add}", f"{task_id} CMake PUBLIC_HEADERS")

    src_anchor = "    json_writer.cpp"
    src_add = "\n".join(f"    {s}" for s in new_sources)
    cm_src = _replace_exact(cm_src, src_anchor, f"{src_anchor}\n{src_add}", f"{task_id} CMake JSONCPP_SOURCES")
    write_lf_text(cm_path, cm_src)


class PatchGenerator:
    """
    Generates unified diff patches for each task's reference implementation
    inside isolated git worktrees.
    """

    def __init__(self, repo_path: Path, workspace: Path) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.workspace = Path(workspace).resolve()
        self.patches_dir = self.workspace / "patches"
        self.patches_dir.mkdir(parents=True, exist_ok=True)

    def generate_all(self, tasks: list[TaskSpec]) -> dict[str, Path]:
        results: dict[str, Path] = {}
        for task in tasks:
            patch_path = self._generate_patch(task)
            if patch_path is None:
                raise RuntimeError(f"Failed to generate reference patch for {task.task_id}")
            results[task.task_id] = patch_path
        return results

    def _generate_patch(self, task: TaskSpec) -> Path | None:
        tid = task.task_id
        if tid not in _NEW_FILES and tid not in ZOD_NEW_FILES and tid not in JSONCPP_NEW_FILES:
            logger.warning("[PatchGenerator] No implementation spec for %s", tid)
            return None

        worktree_path = self.workspace / f"worktree_gen_{tid}"
        if worktree_path.exists():
            shutil.rmtree(str(worktree_path), ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)

        res = run_git(
            ["worktree", "add", "--detach", str(worktree_path), "HEAD"],
            cwd=self.repo_path,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Failed creating git worktree: {res.stderr}")

        try:
            if tid in _NEW_FILES:
                _apply_task_edits(tid, worktree_path)
            elif tid in ZOD_NEW_FILES:
                _apply_zod_task_edits(tid, worktree_path)
            else:
                _apply_jsoncpp_task_edits(tid, worktree_path)
            run_git(["add", "-A"], cwd=worktree_path, check=True)
            diff = run_git(["diff", "--cached", "--no-color"], cwd=worktree_path, check=True)
            patch_content = diff.stdout
            if not patch_content.strip():
                raise RuntimeError(f"Empty unified diff generated for {task.task_id}")

            patch_path = self.patches_dir / f"{task.task_id}.patch"
            write_lf_text(patch_path, patch_content)
            logger.info(
                "[PatchGenerator] Generated real unified diff: %s (%d bytes)",
                patch_path, len(patch_content),
            )
            return patch_path
        finally:
            run_git(["worktree", "remove", "--force", str(worktree_path)], cwd=self.repo_path)
            if worktree_path.exists():
                shutil.rmtree(str(worktree_path), ignore_errors=True)
            run_git(["worktree", "prune"], cwd=self.repo_path)
