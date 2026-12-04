# CLICK-005: Command Execution Lifecycle Hooks

- **Repository:** https://github.com/pallets/click.git
- **Base commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Difficulty:** hard
- **Feature area:** command lifecycle / extensibility
- **Extension point:** `click.core.Command`

---

## Description

`click.Group` supports `result_callback` for post-processing group results, but `click.Command` provides no general pre-execution and post-execution lifecycle hook API for individual commands.

Implement `before_invoke` and `after_invoke` lifecycle hooks directly on `click.Command` (alongside a helper module `click.hooks`):
  - `Command.__init__` initializes isolated `before_hooks` and `after_hooks` lists.
  - `@cmd.before_invoke` and `@cmd.after_invoke` register callbacks taking `(ctx: Context)`.
  - `Command.invoke` runs `before_hooks` in registration order prior to the command callback; raising an exception in a `before_invoke` hook raises `click.Abort` and skips the command callback.
  - `after_hooks` always execute in registration order in a `finally` block even when the command callback raises an exception.

---

## Acceptance Criteria

- @cmd.before_invoke executes before cmd's callback and receives the active Context
- @cmd.after_invoke executes after cmd's callback, including when the callback raises
- Multiple before_invoke and after_invoke hooks execute strictly in registration order
- Raising an exception inside a before_invoke hook raises click.Abort and skips the callback
- Hooks registered on one Command instance do not leak into other Command instances

---

## Test Strategy

Invoke decorated commands via CliRunner recording hook/callback order, exception handling, abort behavior, and multi-command isolation.

---

## Novelty Verification Evidence

- Target modules ['src/click/hooks.py'] do not exist in baseline
- Symbols ['before_invoke', 'after_invoke'] absent from production AST
- Extension hook signatures [('Command', 'before_invoke'), ('Command', 'after_invoke'), ('Command', 'before_hooks'), ('Command', 'after_hooks')] absent from target classes
- Keywords ['before_invoke', 'after_invoke', 'before_hooks', 'after_hooks'] absent across 17 source files
- Test functions ['test_before_and_after_invoke_execution_order', 'test_after_invoke_runs_when_callback_raises', 'test_before_invoke_exception_aborts_and_skips_callback', 'test_command_hooks_isolated_between_commands'] absent across 59 test files

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve Click's startup import budget (`tests/test_imports.py`) and zero-warning policy.
- Estimated implementation size: ~110 lines of Python.
