# CLICK-003: Structured Command Invocation Metadata

- **Repository:** https://github.com/pallets/click.git
- **Base commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Difficulty:** medium
- **Feature area:** context / invocation tracing
- **Extension point:** `click.core.Context`

---

## Description

Click tracks individual parameter sources internally via `ParameterSource` and stores only `info_name` on `Context`, without producing a structured, serializable record of each command invocation and parent-child subcommand lineage.

Implement `click.invocation.InvocationRecord` (exported as `click.InvocationRecord`) and integrate it into `Context` and `Command.parse_args`:
  - Every `Context` initializes `ctx.invocation_record` with `command_name`, UTC `invocation_time`, `pid`, unique UUID4 `invocation_id`, and `parent_invocation_id` linked automatically to `parent.invocation_record.invocation_id`.
  - After parameter parsing in `Command.parse_args`, `ctx.invocation_record.invoked_params` maps each parsed parameter name to its normalized source ('cli', 'env', 'default', 'default_map', or 'prompt').
  - `InvocationRecord.to_dict()` produces a JSON-serializable summary dictionary.

---

## Acceptance Criteria

- ctx.invocation_record is an InvocationRecord attached during Context creation
- invoked_params accurately reflects 'cli', 'env', and 'default' sources after parsing
- invocation_time is a timezone-aware UTC datetime and invocation_id is a valid UUID4 string
- Nested subcommand contexts link parent_invocation_id to their parent context's invocation_id
- record_param rejects invalid source names and to_dict() returns JSON-serializable output

---

## Test Strategy

Invoke standalone commands and nested Group subcommands via CliRunner with CLI args, environment variables, and defaults, inspecting ctx.invocation_record.

---

## Novelty Verification Evidence

- Target modules ['src/click/invocation.py'] do not exist in baseline
- Symbols ['InvocationRecord'] absent from production AST
- Extension hook signatures [('Context', 'invocation_record')] absent from target classes
- Keywords ['InvocationRecord', 'invocation_record', 'parent_invocation_id'] absent across 17 source files
- Test functions ['test_invocation_record_sources_cli_env_default', 'test_invocation_record_nested_group_lineage', 'test_invocation_record_serialization_and_validation'] absent across 59 test files

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve Click's startup import budget (`tests/test_imports.py`) and zero-warning policy.
- Estimated implementation size: ~110 lines of Python.
