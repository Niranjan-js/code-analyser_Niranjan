# Architecture Diagnosis — `click` (`8.5.1`)

- **Verified Baseline SHA:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Modules Analyzed:** `17`
- **Extension Points Discovered:** `7`

## Key Architectural Findings

- **[MEDIUM] complexity-concentration** (`src/click/core.py:1-3825`): `click.core` concentrates 3825 LOC and cyclomatic complexity 654 (11 classes), making isolated helper modules or thin hooks safer than monolithic additions.
- **[INFO] dependency-cycles** (`package-graph`): Detected 3 runtime import cycle(s): [['click._compat', 'click._winconsole'], ['click.exceptions', 'click.utils'], ['click', 'click.core', 'click.decorators', 'click.formatting', 'click.parser', 'click.shell_completion', 'click.termui', 'click.types']]. New modules must import lazily or keep acyclic imports.
- **[INFO] extension-surface** (`click`): Identified 7 AST extension point(s) including click.core.Context, click.core.Command, click.core.Group, click.core.Parameter, click.core.Option.
- **[HIGH] startup-import-budget** (`tests/test_imports.py`): Click enforces `test_light_imports` restricting top-level stdlib imports at `import click` time to `ALLOWED_IMPORTS` (e.g., `dataclasses` and `unicodedata` are NOT allowed at import time).

## Grounded Extension Points

- `click.core.Context` (`src/click/core.py:213`) — hooks: `get_help, invoke, invoke, invoke`
- `click.core.Command` (`src/click/core.py:960`) — hooks: `get_params, format_usage, make_parser, get_help, make_context, parse_args`
- `click.core.Group` (`src/click/core.py:1671`) — hooks: `result_callback, parse_args, invoke`
- `click.core.Parameter` (`src/click/core.py:2209`) — hooks: `consume_value, type_cast_value, process_value, resolve_envvar_value, handle_parse_result`
- `click.core.Option` (`src/click/core.py:2891`) — hooks: `resolve_envvar_value, consume_value, process_value`
- `click.decorators` (`src/click/decorators.py:1`) — hooks: `pass_context, pass_obj, make_pass_decorator, pass_meta_key, command, command`
- `click.testing.CliRunner` (`src/click/testing.py:317`) — hooks: `invoke`
