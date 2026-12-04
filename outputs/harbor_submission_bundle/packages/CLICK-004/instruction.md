# CLICK-004: Configurable Argument Normalization Hooks

- **Repository:** https://github.com/pallets/click.git
- **Base commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Difficulty:** easy
- **Feature area:** type system / argument value processing
- **Extension point:** `click.core.Parameter`

---

## Description

Click's `Context.token_normalize_func` normalizes option names, command names, and Choice keys, but Click provides no built-in per-parameter value normalization hook that transforms raw string input before `ParamType` conversion.

Implement `click.normalizers` (exported as `click.normalizers`) and wire a `normalizer` parameter into `Parameter`, `Option`, and `Argument`:
  - `click.normalizers` provides `strip`, `lower`, `upper`, `slugify`, and `chain(*fns)`.
  - `Parameter(normalizer=...)` accepts a callable `str -> str` (forwarded by `Option` and `Argument`).
  - In `Parameter.type_cast_value`, raw string values are normalized BEFORE `self.type` conversion runs (including `nargs > 1`, `nargs == -1`, and `multiple=True`).

---

## Acceptance Criteria

- click.option('--name', normalizer=click.normalizers.strip) strips input whitespace
- Normalizer runs before type conversion so click.INT parses '  42  ' into integer 42
- click.argument('slug', normalizer=chain(strip, slugify)) normalizes positional arguments
- Supports multiple=True and nargs > 1 parameter values
- click.normalizers provides strip, lower, upper, slugify, and chain helpers

---

## Test Strategy

Invoke Click commands via CliRunner passing padded/mixed-case options, integer options, arguments, nargs>1, and multiple=True options with normalizer hooks.

---

## Novelty Verification Evidence

- Target modules ['src/click/normalizers.py'] do not exist in baseline
- Symbols ['slugify', 'chain_normalizers'] absent from production AST
- Extension hook signatures [('Parameter', 'normalizer'), ('Option', 'normalizer'), ('Argument', 'normalizer')] absent from target classes
- Keywords ['click.normalizers', '_normalize_raw_value'] absent across 17 source files
- Test functions ['test_option_normalizer_before_type_conversion', 'test_argument_normalizer_and_slugify', 'test_normalizer_with_multiple_and_nargs', 'test_builtin_normalizer_functions'] absent across 59 test files

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve Click's startup import budget (`tests/test_imports.py`) and zero-warning policy.
- Estimated implementation size: ~95 lines of Python.
