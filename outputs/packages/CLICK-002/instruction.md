# CLICK-002: Reusable Command Configuration Presets

- **Repository:** https://github.com/pallets/click.git
- **Base commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Difficulty:** medium
- **Feature area:** decorator / command composition
- **Extension point:** `click.decorators`

---

## Description

Click provides `@click.option` and `@click.argument` decorators to attach parameters to individual commands, and `CommandCollection` to merge whole subcommands, but offers no built-in registry and decorator mechanism for capturing a named bundle of parameters and applying cloned copies across multiple commands.

Implement `click.presets` (re-exporting `Preset`, `PresetConflictError`, `preset`, and `apply_preset` at the top-level `click` namespace and `click.decorators`):
  - `@click.preset(name)` captures parameters attached to a stub callable into a named `Preset` instance.
  - `@click.apply_preset(name)` attaches fresh cloned parameter instances to a decorated command callback or `Command`, and `apply_preset(cmd, name)` attaches them directly to an existing `Command` instance.
  - Applying the same preset twice to one command or registering duplicate preset names raises `PresetConflictError`.

---

## Acceptance Criteria

- @click.preset('auth') captures options and arguments from a stub function
- @click.apply_preset('auth') applies independent cloned options to multiple commands
- Preset options appear in --help output and parse values via CliRunner
- apply_preset(cmd, 'auth') attaches preset options to an already-created Command
- Applying a preset twice to the same command or registering duplicate names raises PresetConflictError

---

## Test Strategy

Define presets with @click.preset, apply them to multiple @click.command targets, verify --help rendering, parameter isolation across commands, and PresetConflictError.

---

## Novelty Verification Evidence

- Target modules ['src/click/presets.py'] do not exist in baseline
- Symbols ['Preset', 'PresetConflictError', 'preset', 'apply_preset'] absent from production AST
- Extension hook signatures [('Command', 'apply_preset')] absent from target classes
- Keywords ['PresetConflictError', 'apply_preset', 'clear_registry'] absent across 17 source files
- Test functions ['test_preset_decorator_and_multi_command_reuse', 'test_preset_options_appear_in_help_and_direct_apply', 'test_preset_conflict_on_duplicate_apply_and_name'] absent across 59 test files

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve Click's startup import budget (`tests/test_imports.py`) and zero-warning policy.
- Estimated implementation size: ~125 lines of Python.
